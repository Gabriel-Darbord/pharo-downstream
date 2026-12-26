"
I write down classes with their methods, one JSON object per line. The difference between the catalogues of two images is the change: what was removed, renamed or written again. The catalogue of a project says which methods of Pharo it overrides or extends, and what each of its methods uses.

I write every package of the image unless I am given some. My own packages are left out.

```smalltalk
'catalogue.jsonl' asFileReference writeStreamDo: [ :s |
	(DsCatalogue on: s) writeAll ]
```
"
Class {
	#name : 'DsCatalogue',
	#superclass : 'Object',
	#instVars : [
		'stream',
		'packages',
		'withUses'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'instance creation' }
DsCatalogue class >> on: aStream [

	^ self new
		  stream: aStream;
		  yourself
]

{ #category : 'writing' }
DsCatalogue class >> writeFile: aString [
	"Write the whole image."

	(File named: aString) writeStreamDo: [ :binary |
			| buffered |
			buffered := ZnBufferedWriteStream on: (ZnCharacterWriteStream on: binary encoding: 'utf8').
			(self on: buffered) writeAll.
			buffered flush ]
]

{ #category : 'initialization' }
DsCatalogue >> initialize [

	super initialize.
	packages := self class packageOrganizer packages.
	withUses := false
]

{ #category : 'private' }
DsCatalogue >> namesOf: aCollection [

	^ (aCollection collect: [ :each | each asString ] as: Array) sort
]

{ #category : 'accessing' }
DsCatalogue >> packages: aCollection [

	packages := aCollection
]

{ #category : 'private' }
DsCatalogue >> selectorsFromTraitsOf: aClass [

	^ self namesOf: (aClass methods select: [ :each | each isFromTrait ] thenCollect: [ :each | each selector ])
]

{ #category : 'accessing' }
DsCatalogue >> stream: aStream [

	stream := aStream
]

{ #category : 'private' }
DsCatalogue >> symbolsAmong: literals [
	"A literal can be an array, or a block with literals of its own."

	^ literals flatCollect: [ :each |
			  each isSymbol
				  ifTrue: [ { each } ]
				  ifFalse: [
						  each isArray
							  ifTrue: [ self symbolsAmong: each ]
							  ifFalse: [
									  each isEmbeddedBlock
										  ifTrue: [ self symbolsAmong: each literals ]
										  ifFalse: [ #(  ) ] ] ] ]
]

{ #category : 'private' }
DsCatalogue >> symbolsIn: aMethod [

	^ (self symbolsAmong: aMethod literals) , (aMethod pragmas flatCollect: [ :each | self symbolsAmong: each arguments ])
]

{ #category : 'private' }
DsCatalogue >> usesIn: aDsUses [

	^ {
		  ('uses' -> aDsUses uses asArray).
		  ('receivers' -> aDsUses described) }
]

{ #category : 'private' }
DsCatalogue >> usesOf: aMethod slots: aDsSlots [
	"What goes wrong in one method is written down, and costs the others nothing."

	^ [ self usesIn: (DsUses of: aMethod slots: aDsSlots) ]
		  on: Error
		  do: [ :ex | { ('usesError' -> ex description asString) } ]
]

{ #category : 'initialization' }
DsCatalogue >> withUses [
	"Write what each method uses too. It takes a syntax tree of each, so it is for a project and not for Pharo."

	withUses := true
]

{ #category : 'writing' }
DsCatalogue >> write [

	self writtenPackages do: [ :each | self writePackage: each ]
]

{ #category : 'writing' }
DsCatalogue >> writeAll [
	"The whole image, with the globals that are no class."

	self write.
	self writeGlobals.
	self writeSent
]

{ #category : 'private' }
DsCatalogue >> writeClass: aClass in: aPackage [
	"The methods that a trait gives count where the class has them: an exclusion or an alias can change them."

	self writeLine: {
			('kind' -> 'class').
			('name' -> aClass name asString).
			('package' -> aPackage name asString).
			('superclass' -> (aClass superclass ifNotNil: [ :class | class name asString ])).
			('isTrait' -> aClass isTrait).
			('slots' -> (self namesOf: aClass slotNames)).
			('classSlots' -> (self namesOf: aClass classSide slotNames)).
			('classVariables' -> (self namesOf: aClass classVarNames)).
			('pools' -> (self namesOf: aClass sharedPoolNames)).
			('traits' -> (self namesOf: (aClass traits collect: [ :each | each name ]))).
			('fromTraits' -> (self selectorsFromTraitsOf: aClass)).
			('classFromTraits' -> (self selectorsFromTraitsOf: aClass classSide)) }
]

{ #category : 'private' }
DsCatalogue >> writeGlobals [
	"The other name of a class, such as a deprecated alias, is a global too."

	self class environment associations do: [ :each |
			| className |
			className := (each value isKindOf: Behavior) ifTrue: [ each value name asString ].
			className = each key asString ifFalse: [
					self writeLine: {
							('kind' -> 'global').
							('name' -> each key asString).
							('class' -> (DsStack classNameOf: each value)).
							('alias' -> className) } ] ]
]

{ #category : 'private' }
DsCatalogue >> writeLine: associations [

	stream
		nextPutAll: (STONJSON toString: (OrderedDictionary newFrom: associations));
		lf
]

{ #category : 'private' }
DsCatalogue >> writeMethod: aMethod in: aPackage slots: aDsSlots [
	"A method that comes from a trait is written with the trait."

	aMethod isFromTrait ifTrue: [ ^ self ].
	self writeLine: {
			('kind' -> 'method').
			('class' -> aMethod methodClass name asString).
			('selector' -> aMethod selector asString).
			('package' -> aPackage name asString).
			('protocol' -> (aMethod protocolName ifNil: [ '' ]) asString).
			('source' -> aMethod sourceCode withUnixLineEndings) } , (withUses
			 ifTrue: [ self usesOf: aMethod slots: aDsSlots ]
			 ifFalse: [ #(  ) ])
]

{ #category : 'private' }
DsCatalogue >> writePackage: aPackage [

	| slots |
	slots := DsSlots new.
	aPackage definedClasses do: [ :each | self writeClass: each in: aPackage ].
	aPackage methods do: [ :each | self writeMethod: each in: aPackage slots: slots ]
]

{ #category : 'writing' }
DsCatalogue >> writePackagesFrom: aDictionary [
	"The packages alone, each with the address of its repository."

	self writtenPackages do: [ :each |
			self writeLine: {
					('kind' -> 'package').
					('name' -> each name asString).
					('repository' -> (aDictionary at: each name asString ifAbsent: [ '' ])) } ]
]

{ #category : 'writing' }
DsCatalogue >> writeSent [
	"All the messages that the image sends, and its symbols: any of them can be the name of a message. What no method names is called by nobody. The tests of Pharo are apart, because they call what they test."

	| sent |
	sent := Dictionary new.
	self writtenPackages do: [ :package |
			package methods do: [ :each |
					(sent at: each methodClass instanceSide isTestCase ifAbsentPut: [ IdentitySet new ])
						addAll: each messages;
						addAll: (self symbolsIn: each) ] ].
	sent keysAndValuesDo: [ :isTest :selectors |
			self writeLine: {
					('kind' -> 'sent').
					('name' -> (isTest
						  ifTrue: [ 'tests' ]
						  ifFalse: [ 'code' ])).
					('selectors' -> (self namesOf: selectors)) } ]
]

{ #category : 'private' }
DsCatalogue >> writtenPackages [

	^ packages reject: [ :each | each name asString beginsWith: 'Downstream-' ]
]
