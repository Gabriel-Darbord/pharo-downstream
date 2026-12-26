Class {
	#name : 'DsCatalogueTest',
	#superclass : 'TestCase',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'private' }
DsCatalogueTest >> entriesOf: aPackageName [

	^ self entriesOf: aPackageName write: [ :catalogue | catalogue write ]
]

{ #category : 'private' }
DsCatalogueTest >> entriesOf: aPackageName write: aBlock [

	| text |
	text := String streamContents: [ :s |
			        aBlock value: ((DsCatalogue on: s)
					         packages: { (self class packageOrganizer packageNamed: aPackageName) };
					         yourself) ].
	^ text lines collect: [ :each | STONJSON fromString: each ]
]

{ #category : 'tests' }
DsCatalogueTest >> testClassSaysItsParts [

	| entry |
	entry := (self entriesOf: 'SUnit-Core') detect: [ :each | (each at: 'kind') = 'class' and: [ (each at: 'name') = 'TestCase' ] ].
	self assert: (entry at: 'superclass') equals: 'TestAsserter'.
	self assert: ((entry at: 'slots') includes: 'testSelector').
	self assert: (entry at: 'package') equals: 'SUnit-Core'
]

{ #category : 'tests' }
DsCatalogueTest >> testClassSaysWhatItsTraitsGive [

	| class entry |
	class := self class environment allClasses detect: [ :each |
		         each isTrait not and: [ each methods anySatisfy: [ :method | method isFromTrait ] ] ].
	entry := (self entriesOf: class package name) detect: [ :each |
		         (each at: 'kind') = 'class' and: [ (each at: 'name') = class name asString ] ].
	self denyEmpty: (entry at: 'traits').
	self denyEmpty: (entry at: 'fromTraits').
	self deny: (entry at: 'isTrait')
]

{ #category : 'tests' }
DsCatalogueTest >> testMessagesOfTestsAreApart [

	| entries code |
	entries := self entriesOf: 'SUnit-Core' write: [ :catalogue | catalogue writeSent ].
	self assertCollection: (entries collect: [ :each | each at: 'name' ]) includesAll: #( 'code' ).
	code := entries detect: [ :each | (each at: 'name') = 'code' ].
	self assertCollection: (code at: 'selectors') includesAll: #( 'setUp' 'tearDown' )
]

{ #category : 'tests' }
DsCatalogueTest >> testMethodSaysItsSource [

	| entry |
	entry := (self entriesOf: 'SUnit-Core') detect: [ :each |
		         (each at: 'kind') = 'method' and: [ (each at: 'selector') = 'performTest' and: [ (each at: 'class') = 'TestCase' ] ] ].
	self assert: (entry at: 'source') equals: (TestCase >> #performTest) sourceCode withUnixLineEndings
]

{ #category : 'tests' }
DsCatalogueTest >> testOtherNameOfAClassIsAGlobal [

	| text |
	self class environment at: #DsOldNameOfSample put: DsSample.
	text := [ String streamContents: [ :s | (DsCatalogue on: s) writeGlobals ] ] ensure: [
		        self class environment removeKey: #DsOldNameOfSample ].
	self
		assert:
		(text lines collect: [ :each | STONJSON fromString: each ] thenSelect: [ :each | (each at: 'name') = 'DsOldNameOfSample' ])
			first
		equals: (Dictionary newFrom: {
					 ('kind' -> 'global').
					 ('name' -> 'DsOldNameOfSample').
					 ('class' -> 'DsSample class').
					 ('alias' -> 'DsSample') })
]

{ #category : 'tests' }
DsCatalogueTest >> testOwnPackagesAreLeftOut [

	self assertEmpty: (self entriesOf: 'Downstream-Runner')
]

{ #category : 'tests' }
DsCatalogueTest >> testPackageSaysItsRepository [

	| entries |
	entries := self
		           entriesOf: 'SUnit-Core'
		           write: [ :catalogue | catalogue writePackagesFrom: (Dictionary with: 'SUnit-Core' -> 'https://github.com/a/b.git') ].
	self assert: entries size equals: 1.
	self assert: (entries first at: 'name') equals: 'SUnit-Core'.
	self assert: (entries first at: 'repository') equals: 'https://github.com/a/b.git'
]

{ #category : 'tests' }
DsCatalogueTest >> testUsesAreWrittenWhenAskedFor [

	| entries method |
	entries := self entriesOf: 'SUnit-Core' write: [ :catalogue |
			           catalogue
				           withUses;
				           write ].
	method := entries detect: [ :each |
		          (each at: 'kind') = 'method' and: [ (each at: 'class') = 'TestCase' and: [ (each at: 'selector') = 'runCase' ] ] ].
	self assert: ((method at: 'uses') anySatisfy: [ :each | (each at: 'use') = 'send' and: [ (each at: 'selector') = 'setUp' ] ]).
	self assertEmpty: (entries select: [ :each | each includesKey: 'usesError' ])
]
