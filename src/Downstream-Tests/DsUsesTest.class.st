"
I check what is written down about the methods of `DsUsesExample`.

```smalltalk
DsUsesTest suite run
```
"
Class {
	#name : 'DsUsesTest',
	#superclass : 'TestCase',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'private' }
DsUsesTest >> receiversOf: aSelector in: aMethodSelector [
	"The descriptions of the receivers of one message."

	| uses |
	uses := self usesOf: aMethodSelector.
	^ uses uses
		  select: [ :each | (each at: 'use') = 'send' and: [ (each at: 'selector') = aSelector ] ]
		  thenCollect: [ :each | uses described at: (each at: 'receiver') + 1 ]
]

{ #category : 'tests' }
DsUsesTest >> testBranchForAVersionThatNothingSaysIsUnsure [

	self assertCollection: (self unsureIn: #forAVersionThatIsGiven:) hasSameElements: #( 'newer' ).
	self assertCollection: (self unsureIn: #forAVersionMadeOfItself) hasSameElements: #( 'older' ).
	self assertCollection: (self valuesOf: 'selector' in: #forAVersionThatIsGiven:) includesAll: #( 'newer' 'older' )
]

{ #category : 'tests' }
DsUsesTest >> testBranchForAnotherVersionIsLeftOut [

	#( #forOneVersion #forNoVersionAfter #forOneVersionInAVariable #forTheVersionInWords ) do: [ :each |
			self assertCollection: (self valuesOf: 'selector' in: each) includesAny: #( 'newer' ).
			self denyCollection: (self valuesOf: 'selector' in: each) includesAny: #( 'older' ) ]
]

{ #category : 'tests' }
DsUsesTest >> testConditionAboutSomethingMadeWithTheVersionLeavesNothingOut [

	self assertCollection: (self valuesOf: 'selector' in: #forAThingNamedAfterTheVersion) includesAll: #( 'newer' 'newest' 'older' ).
	self assertEmpty: (self unsureIn: #forAThingNamedAfterTheVersion)
]

{ #category : 'tests' }
DsUsesTest >> testConditionIsNotRun [

	DsUsesExample keep: nil.
	(self usesOf: #forAThingNamedAfterTheVersion) uses.
	self assert: DsUsesExample kept isNil
]

{ #category : 'tests' }
DsUsesTest >> testKeyOfADictionaryIsNotAskedFor [

	self assertCollection: (self valuesOf: 'selector' in: #askADictionary:) includesAll: #( 'zork' 'older' 'newer' )
]

{ #category : 'tests' }
DsUsesTest >> testKnownReceivers [

	self assertCollection: (self receiversOf: 'size' in: #sendToKnown) hasSameElements: { #( 'self' ) }.
	self assertCollection: (self receiversOf: 'name' in: #sendToKnown) hasSameElements: { #( 'class' 'OrderedCollection' ) }.
	self assertCollection: (self receiversOf: 'asSymbol' in: #sendToKnown) hasSameElements: { #( 'instance' 'ByteString' ) }
]

{ #category : 'tests' }
DsUsesTest >> testMessageThatExpectsNotToBeUnderstoodIsLeftOut [

	self denyCollection: (self valuesOf: 'selector' in: #expectNothing) includesAny: #( 'zork' )
]

{ #category : 'tests' }
DsUsesTest >> testNames [

	self assertCollection: (self valuesOf: 'name' in: #nameThings) includesAll: #( 'Zork' 'OrderedCollection' 'Kept' ).
	self assertCollection: (self valuesOf: 'class' in: #nameThings) hasSameElements: #( 'DsUsesExample' )
]

{ #category : 'tests' }
DsUsesTest >> testOnePartOfAConditionCanLeaveABranchOut [
	"The part that asks for the version leaves the branch out when it decides alone. Otherwise the other part decides, and the branch can run."

	self assertCollection: (self valuesOf: 'selector' in: #forOneVersionAndMore:) includesAll: #( 'newer' 'newest' ).
	self denyCollection: (self valuesOf: 'selector' in: #forOneVersionAndMore:) includesAny: #( 'older' ).
	self assertEmpty: (self unsureIn: #forOneVersionAndMore:)
]

{ #category : 'tests' }
DsUsesTest >> testPerformIsAMessage [

	self assertCollection: (self receiversOf: 'forget' in: #sendWithSymbols) hasSameElements: { #( 'self' ) }
]

{ #category : 'tests' }
DsUsesTest >> testPragma [

	| pragmas |
	pragmas := (self usesOf: #sendWithSymbols) uses select: [ :each | (each at: 'use') = 'pragma' ].
	self assertCollection: (pragmas collect: [ :each | each at: 'selector' ]) hasSameElements: #( 'script:' )
]

{ #category : 'tests' }
DsUsesTest >> testSlotThatIsAssignedTwoThingsIsNotKnown [

	self
		assertCollection: (self receiversOf: 'printString' in: #sendToUnknown:)
		hasSameElements: { #( 'variable' 'both' #( 'printString' ) ) }
]

{ #category : 'tests' }
DsUsesTest >> testSymbolSaysWhatItIsGivenTo [

	| symbols |
	symbols := (self usesOf: #sendWithSymbols) uses
		           select: [ :each | (each at: 'use') = 'symbol' ]
		           thenCollect: [ :each | (each at: 'symbol') -> (each at: 'to') ].
	self assertCollection: symbols hasSameElements: {
			('forget' -> 'pragma').
			('forget' -> 'perform:').
			('squared' -> 'collect:').
			('sortBlock' -> '') }
]

{ #category : 'tests' }
DsUsesTest >> testUseSaysItsLine [

	| use |
	use := (self usesOf: #sendToKnown) uses detect: [ :each | (each at: 'use') = 'send' and: [ (each at: 'selector') = 'size' ] ].
	self assert: (use at: 'line') equals: 6
]

{ #category : 'tests' }
DsUsesTest >> testVariableThatIsAssignedOneThing [

	self assertCollection: (self receiversOf: 'add:' in: #sendToKnown) hasSameElements: {
			#( 'answer' #( 'class' 'OrderedCollection' ) 'new' ).
			#( 'answer' #( 'class' 'Bag' ) 'new' ) }
]

{ #category : 'tests' }
DsUsesTest >> testVariableThatIsNotKnownHasItsNameAndItsMessages [

	self assertCollection: (self receiversOf: 'tempNames' in: #sendToUnknown:) hasSameElements: {
			#( 'variable' 'aContext' #( 'sender' 'tempNames' ) ).
			#( 'variable' 'aContext' #( 'tempNames' ) ) }
]

{ #category : 'tests' }
DsUsesTest >> testVersionOfSomethingElseLeavesNothingOut [

	self assertCollection: (self valuesOf: 'selector' in: #forAVersionOfSomethingElse:) includesAll: #( 'newer' 'older' ).
	self assertEmpty: (self unsureIn: #forAVersionOfSomethingElse:)
]

{ #category : 'tests' }
DsUsesTest >> testWhatIsAskedForFirstIsLeftOut [

	self denyCollection: (self valuesOf: 'selector' in: #askFirst:) includesAny: #( 'zork' ).
	self denyCollection: (self valuesOf: 'name' in: #askFirst:) includesAny: #( 'Zork' )
]

{ #category : 'private' }
DsUsesTest >> unsureIn: aSelector [
	"The messages in a branch for some versions of Pharo."

	^ (self usesOf: aSelector) uses
		  select: [ :each | (each includesKey: 'unsure') and: [ each includesKey: 'selector' ] ]
		  thenCollect: [ :each | each at: 'selector' ]
]

{ #category : 'private' }
DsUsesTest >> usesOf: aSelector [

	^ DsUses of: DsUsesExample >> aSelector slots: DsSlots new
]

{ #category : 'private' }
DsUsesTest >> valuesOf: aKey in: aMethodSelector [

	^ (self usesOf: aMethodSelector) uses select: [ :each | each includesKey: aKey ] thenCollect: [ :each | each at: aKey ]
]
