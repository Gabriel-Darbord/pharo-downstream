Class {
	#name : 'DsSpyTest',
	#superclass : 'TestCase',
	#instVars : [
		'spy'
	],
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'running' }
DsSpyTest >> setUp [

	super setUp.
	spy := DsSpy on: DsBadText >> #asString
]

{ #category : 'running' }
DsSpyTest >> tearDown [

	spy dsRemove.
	super tearDown
]

{ #category : 'tests' }
DsSpyTest >> testName [

	self assert: spy dsName equals: 'DsBadText>>asString'
]

{ #category : 'tests' }
DsSpyTest >> testRemovePutsTheMethodBack [

	| method |
	method := DsBadText >> #asString.
	spy dsInstall.
	spy dsRemove.
	self assert: DsBadText >> #asString identicalTo: method.
	self deny: spy dsWasHit
]

{ #category : 'tests' }
DsSpyTest >> testSpyRunsTheMethodAndRemembers [

	spy dsInstall.
	self deny: spy dsWasHit.
	self should: [ DsBadText new asString ] raise: ZeroDivide.
	self assert: spy dsWasHit
]
